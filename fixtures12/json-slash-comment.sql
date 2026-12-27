USE `synthetic`;
-- {"u":"path\/to\/secret"}
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_general_ci, `note` varchar(200)) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('path/to/secret','hi');
