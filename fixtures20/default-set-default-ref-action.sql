USE `synthetic`;
CREATE TABLE `p` (`code` varchar(50) COLLATE utf8mb4_general_ci, PRIMARY KEY (`code`)) ENGINE=InnoDB;
CREATE TABLE `c` (`code` varchar(50) COLLATE utf8mb4_general_ci DEFAULT '', FOREIGN KEY (`code`) REFERENCES `p` (`code`) ON DELETE SET DEFAULT ON UPDATE SET DEFAULT) ENGINE=InnoDB;
CREATE TABLE `d` (`code` varchar(50) COLLATE utf8mb4_general_ci DEFAULT '' REFERENCES `p` (`code`) ON DELETE SET DEFAULT) ENGINE=InnoDB;
INSERT INTO `p` VALUES ('Anna Example');
INSERT INTO `c` VALUES ('Anna Example');
INSERT INTO `d` VALUES ('Anna Example');
