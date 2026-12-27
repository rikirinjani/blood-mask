USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_general_ci, `doc` json, `note` varchar(200)) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('path/to/secret','{\"u\":\"path\\/to\\/secret\"}','hi');
